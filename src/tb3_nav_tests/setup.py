from setuptools import find_packages, setup

package_name = 'tb3_nav_tests'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='yangguofeng-dev',
    maintainer_email='323067350+yangguofeng-dev@users.noreply.github.com',
    description='Automated NavigateToPose regression tests for Nav2 simulation',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'nav_goal_test = tb3_nav_tests.nav_goal_test:main',
            'nav_batch_test = tb3_nav_tests.nav_batch_test:main',
            'nav_compare = tb3_nav_tests.compare_reports:main',
        ],
    },
)
